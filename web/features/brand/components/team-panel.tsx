"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/features/auth";

import type { BrandRole } from "../api";
import {
  useChangeMemberRole,
  useInvitations,
  useInviteMember,
  useMembers,
  useRemoveMember,
  useRevokeInvitation,
} from "../hooks";
import { inviteSchema, type InviteInput } from "../schemas";

const ROLES: BrandRole[] = ["creator", "manager", "admin"];

const roleSelectClass =
  "h-8 rounded-md border border-input bg-background px-2 text-sm focus-visible:outline-2";

function InviteForm({ brandId }: { brandId: string }) {
  const invite = useInviteMember(brandId);
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<InviteInput>({
    resolver: zodResolver(inviteSchema),
    defaultValues: { email: "", role: "creator" },
  });

  return (
    <form
      noValidate
      className="flex flex-wrap items-end gap-3"
      onSubmit={handleSubmit((values) =>
        invite.mutate(values, { onSuccess: () => reset() }),
      )}
    >
      <div className="flex min-w-56 flex-1 flex-col gap-1.5">
        <Label htmlFor="invite-email">Invite by email</Label>
        <Input
          id="invite-email"
          type="email"
          placeholder="teammate@company.com"
          aria-invalid={!!errors.email}
          {...register("email")}
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="invite-role">Role</Label>
        <select id="invite-role" className={roleSelectClass} {...register("role")}>
          {ROLES.map((role) => (
            <option key={role} value={role}>
              {role}
            </option>
          ))}
        </select>
      </div>
      <Button type="submit" disabled={invite.isPending}>
        {invite.isPending ? "Inviting…" : "Invite"}
      </Button>
      <div className="w-full">
        {errors.email?.message ? (
          <p role="alert" className="text-sm text-destructive">
            {errors.email.message}
          </p>
        ) : null}
        {invite.error ? (
          <p role="alert" className="text-sm text-destructive">
            {invite.error.message}
          </p>
        ) : null}
        {invite.isSuccess ? (
          <p role="status" className="text-sm text-green-600 dark:text-green-400">
            {invite.data.attached_existing_user
              ? `${invite.data.member?.email} was added to the brand.`
              : `Invitation sent — they'll join when they sign up.`}
          </p>
        ) : null}
      </div>
    </form>
  );
}

export function TeamPanel({ brandId, myRole }: { brandId: string; myRole: BrandRole }) {
  const { user } = useAuth();
  const isAdmin = myRole === "admin";
  const members = useMembers(brandId);
  const invitations = useInvitations(brandId, isAdmin);
  const changeRole = useChangeMemberRole(brandId);
  const removeMember = useRemoveMember(brandId);
  const revoke = useRevokeInvitation(brandId);

  return (
    <div className="flex flex-col gap-6">
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Members</CardTitle>
          <CardDescription>Roles: creator drafts, manager approves, admin manages.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          {members.isPending ? (
            <div className="flex flex-col gap-2" aria-busy="true">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : members.isError ? (
            <p role="alert" className="text-sm text-destructive">
              Could not load members.{" "}
              <button className="underline" onClick={() => members.refetch()}>
                Retry
              </button>
            </p>
          ) : (
            <ul className="divide-y">
              {members.data.map((member) => (
                <li key={member.user_id} className="flex flex-wrap items-center gap-3 py-2.5">
                  <div className="min-w-40 flex-1">
                    <p className="text-sm font-medium">
                      {member.name}
                      {member.user_id === user?.id ? (
                        <span className="text-muted-foreground"> (you)</span>
                      ) : null}
                    </p>
                    <p className="text-xs text-muted-foreground">{member.email}</p>
                  </div>
                  {isAdmin ? (
                    <>
                      <label className="sr-only" htmlFor={`role-${member.user_id}`}>
                        Role for {member.name}
                      </label>
                      <select
                        id={`role-${member.user_id}`}
                        className={roleSelectClass}
                        value={member.role}
                        disabled={changeRole.isPending}
                        onChange={(event) =>
                          changeRole.mutate({
                            userId: member.user_id,
                            role: event.target.value as BrandRole,
                          })
                        }
                      >
                        {ROLES.map((role) => (
                          <option key={role} value={role}>
                            {role}
                          </option>
                        ))}
                      </select>
                      <Button
                        variant="destructive"
                        size="sm"
                        disabled={removeMember.isPending}
                        onClick={() => {
                          if (window.confirm(`Remove ${member.name} from this brand?`)) {
                            removeMember.mutate(member.user_id);
                          }
                        }}
                      >
                        Remove
                      </Button>
                    </>
                  ) : (
                    <span className="text-sm text-muted-foreground">{member.role}</span>
                  )}
                </li>
              ))}
            </ul>
          )}
          {changeRole.error ? (
            <p role="alert" className="text-sm text-destructive">
              {changeRole.error.message}
            </p>
          ) : null}
          {removeMember.error ? (
            <p role="alert" className="text-sm text-destructive">
              {removeMember.error.message}
            </p>
          ) : null}
        </CardContent>
      </Card>

      {isAdmin ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Invite teammates</CardTitle>
            <CardDescription>
              Existing accounts join immediately; new emails join on signup.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <InviteForm brandId={brandId} />
            {invitations.data && invitations.data.length > 0 ? (
              <div>
                <h3 className="mb-2 text-sm font-medium">Pending invitations</h3>
                <ul className="divide-y">
                  {invitations.data.map((invitation) => (
                    <li key={invitation.id} className="flex items-center gap-3 py-2">
                      <span className="flex-1 text-sm">{invitation.email}</span>
                      <span className="text-xs text-muted-foreground">{invitation.role}</span>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={revoke.isPending}
                        onClick={() => revoke.mutate(invitation.id)}
                      >
                        Revoke
                      </Button>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
